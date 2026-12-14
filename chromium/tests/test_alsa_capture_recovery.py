# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Pinned real ReadAudio/Recover regression with instrumented native boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import shutil
import subprocess
import tempfile

PROJECT=Path(__file__).resolve().parents[2]
SOURCE='media/audio/alsa/alsa_input.cc'
HEADER='media/audio/alsa/alsa_input.h'
UTIL='media/audio/alsa/alsa_util.cc'
SOURCE_SHA='d7bee28a91bd8763f47a44ea113e561ad88adb76037ee36e3f3317d5e4d8ad14'
HEADER_SHA='5cbbd7edf47fac7da2105fb495d1ba486dc2ae601a572645906bb5ba9d94dccb'
UTIL_SHA='9f0f7d1ba0198ba056a87f39af1206ea0f3918672343d98ac5612d63ff869cf5'
PATCH=PROJECT/'chromium/patches/0360-alsa-capture-fresh-read-batches.patch'


def methods(source):
    result=[source[:source.index('#include')]]
    result.append(source[source.index('static const snd_pcm_format_t'):source.index('const char AlsaPcmInputStream::kAutoSelectDevice[]')])
    for name in ('Open','Start','Recover','ScheduleRead','ReadAudio'):
        key='AlsaPcmInputStream::'+name+'('
        if key not in source:continue
        pos=source.index(key);start=source.rfind('\n',0,pos)+1
        end=source.index('\n}\n',pos)+3
        result.append(source[start:end])
    return '\n'.join(result)


def declarations(header):
    result=[]
    enum=re.search(r'enum class Recovery\s*\{[^}]+\};',header,re.S)
    if enum:result.append(enum[0])
    for pattern in (r'OpenOutcome Open\(\) override;',r'void Start\([^;]+;',r'(?:bool|Recovery) Recover\([^;]+;',r'void ScheduleRead\([^;]+;',r'void ReadAudio\(\);'):
        value=re.search(pattern,header)
        if value:result.append(value[0].replace(' override',''))
    return '\n'.join(result)


def utility_method(source,definition):
    start=source.index(definition);end=source.index('\n}\n',start)+3
    return source[:source.index('#include')]+source[start:end]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,default=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150')))
    parser.add_argument('--control-only',action='store_true')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if not args.source_root.is_dir():
        if args.output or args.control_only:raise ValueError('Explicit real-source test needs the pinned Chromium checkout')
        print('SKIP actual ALSA source regression: provide CHROMIUM_SOURCE or --source-root; no source is downloaded')
        return
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    revision=json.loads((PROJECT/'chromium/sources.json').read_text())['chromium']['revision']
    env=dict(os.environ,GIT_NO_LAZY_FETCH='1')
    original={name:subprocess.check_output(['git','-C',str(args.source_root),'show',revision+':'+name],env=env)
        for name in (SOURCE,HEADER,UTIL)}
    assert hashlib.sha256(original[SOURCE]).hexdigest()==SOURCE_SHA
    assert hashlib.sha256(original[HEADER]).hexdigest()==HEADER_SHA
    assert hashlib.sha256(original[UTIL]).hexdigest()==UTIL_SHA
    if args.output:args.output.mkdir(parents=True,exist_ok=False,mode=0o700)
    harness=Path(__file__).with_name('alsa_capture_recovery_test.cc')
    open_harness=Path(__file__).with_name('alsa_capture_open_test.cc')
    hw_harness=Path(__file__).with_name('alsa_capture_hw_test.cc')
    compiler=Path(shutil.which('c++')).resolve(strict=True)
    frozen={path:hashlib.sha256(path.read_bytes()).hexdigest() for path in (Path(__file__),harness,open_harness,hw_harness)}
    if not args.control_only:frozen[PATCH]=hashlib.sha256(PATCH.read_bytes()).hexdigest()
    report=dict(source_sha256=SOURCE_SHA,header_sha256=HEADER_SHA,util_sha256=UTIL_SHA,hardware_accepted=False,results={},
        harness_sha256=frozen[harness],open_harness_sha256=frozen[open_harness],hw_harness_sha256=frozen[hw_harness],runner_sha256=frozen[Path(__file__)],
        compiler_sha256=hashlib.sha256(compiler.read_bytes()).hexdigest(),
        compiler_version=subprocess.check_output([str(compiler),'--version'],text=True).splitlines()[0],method_inputs={})
    with tempfile.TemporaryDirectory(prefix='alsa-native-') as temporary:
        root=Path(temporary)
        for name,data in original.items():
            target=root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
        candidates={'original':tuple(original[name].decode() for name in (SOURCE,HEADER,UTIL))}
        if not args.control_only:
            subprocess.run(['git','apply','--check','--whitespace=error-all',str(PATCH)],cwd=root,check=True)
            subprocess.run(['git','apply','--whitespace=error-all',str(PATCH)],cwd=root,check=True)
            candidates['patched']=tuple((root/name).read_text() for name in (SOURCE,HEADER,UTIL))
            report['patch_sha256']=hashlib.sha256(PATCH.read_bytes()).hexdigest()
        for name,(source,header,util) in candidates.items():
            build=root/name;build.mkdir()
            (build/'alsa_methods.inc').write_text(methods(source))
            (build/'alsa_declarations.inc').write_text(declarations(header))
            report['method_inputs'][name]={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in build.iterdir()}
            binary=build/'test'
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(build),
                str(harness),'-o',str(binary)],check=True)
            testenv=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
            mode='control' if name=='original' else 'fixed'
            done=subprocess.run([str(binary),mode],env=testenv,text=True,capture_output=True,timeout=10,check=True)
            report['results'][name]=json.loads(done.stdout)
            assert not done.stderr,done.stderr
            if name=='original':
                failed=subprocess.run([str(binary),'fixed'],env=testenv,text=True,capture_output=True,timeout=10)
                assert failed.returncode==-signal.SIGABRT and 'source.device.read_calls==1' in failed.stderr,failed.stderr
                report['original_fails_new_expectation']=True
                if args.output:(args.output/'original-regression.txt').write_text(failed.stderr)
            (build/'alsa_opendevice.inc').write_text(utility_method(util,'static snd_pcm_t* OpenDevice('))
            (build/'alsa_setparams.inc').write_text(utility_method(util,'int SetParams('))
            start=util.index('int ConfigureHwParams(');signature=util[start:util.index('{',start)]
            (build/'alsa_hw_mock.inc').write_text(signature+'''{
              (void)handle;(void)format;(void)access;(void)channels;(void)sample_rate;(void)soft_resample;
              assert((frames_per_buffer==8191&&frames_per_period==1023)||
                  (frames_per_buffer==8192&&frames_per_period==1024));
              wrapper->requested_buffer=frames_per_buffer;wrapper->requested_period=frames_per_period;
              ++wrapper->custom_calls;wrapper->order.push_back("custom");
              frames_per_buffer=8192;frames_per_period=1024;return wrapper->custom_error;
            }
            ''')
            open_binary=build/'open-test'
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(build),
                str(open_harness),'-o',str(open_binary)],check=True)
            opened=subprocess.run([str(open_binary),mode],env=testenv,text=True,capture_output=True,timeout=10,check=True)
            assert not opened.stderr,opened.stderr
            report['results'][name]['utility']=json.loads(opened.stdout)
            report['method_inputs'][name].update({p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                for p in build.glob('alsa_*.inc')})
            if name=='original':
                failed=subprocess.run([str(open_binary),'fixed'],env=testenv,text=True,capture_output=True,timeout=10)
                assert failed.returncode==-signal.SIGABRT and 'wrapper.custom_calls==1' in failed.stderr
                if args.output:(args.output/'original-period-regression.txt').write_text(failed.stderr)
            (build/'alsa_hwparams.inc').write_text(utility_method(util,'int ConfigureHwParams('))
            hw_binary=build/'hw-test'
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(build),
                str(hw_harness),'-o',str(hw_binary)],check=True)
            configured=subprocess.run([str(hw_binary),mode],env=testenv,text=True,capture_output=True,timeout=10,check=True)
            assert not configured.stderr,configured.stderr
            report['results'][name]['hardware_parameters']=json.loads(configured.stdout)
            report['method_inputs'][name]['alsa_hwparams.inc']=hashlib.sha256((build/'alsa_hwparams.inc').read_bytes()).hexdigest()
            if name=='original':
                failed=subprocess.run([str(hw_binary),'fixed'],env=testenv,text=True,capture_output=True,timeout=10)
                assert failed.returncode==-signal.SIGABRT and '==0' in failed.stderr
                if args.output:(args.output/'original-hardware-regression.txt').write_text(failed.stderr)
    assert all(hashlib.sha256(path.read_bytes()).hexdigest()==digest for path,digest in frozen.items())
    report['inputs_unchanged']=True
    if args.output:
        path=args.output/'receipt.json';path.write_text(json.dumps(report,indent=2)+'\n');path.chmod(0o600)
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
