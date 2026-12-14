# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run pinned real sink/shared-proxy methods with native-boundary substitutes."""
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

ROOT = Path(__file__).resolve().parents[2]
PREFIX = 'third_party/blink/renderer/modules/'
CC = PREFIX+'mediastream/webaudio_media_stream_audio_sink.cc'
HEADER = PREFIX+'mediastream/webaudio_media_stream_audio_sink.h'
PROXY = PREFIX+'webrtc/webrtc_audio_renderer.cc'
HASHES = {CC: '3f86c65becc0925b45e92167c4c3cb77aa740e2bb9e10810a17f22585ffe8614',
          HEADER: '769c2fe3c805a44b754f56a21221918b00191e17f4ca1f1fbcd69a4f63de6e97',
          PROXY: '736b84458db177d73643d6875711b15d791644be6d96170912f445f56ee11c42'}
PATCH = ROOT/'chromium/patches/0370-webrtc-webaudio-decoder-clock.patch'


def extract(source):
    methods = [source[:source.index('#include')]]
    for name in ('WebAudioMediaStreamAudioSink', '~WebAudioMediaStreamAudioSink',
                 'StartRemoteAudioClock', 'StopRemoteAudioClock', 'OnReadyStateChanged'):
        key = 'WebAudioMediaStreamAudioSink::'+name+'('
        if key not in source:
            methods.append('void WebAudioMediaStreamAudioSink::'+name+'() {}')
            continue
        pos = source.index(key)
        methods.append(source[source.rfind('\n', 0, pos)+1:source.index('\n}\n', pos)+3])
    return '\n'.join(methods)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, default=Path(os.environ.get('CHROMIUM_SOURCE', '/srv/Pb-build/research/chromium/chromium-150')))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if not args.source_root.is_dir():
        if args.output:
            raise ValueError('Pinned Chromium source required')
        print('SKIP actual WebAudio clock source test: provide CHROMIUM_SOURCE; no download')
        return
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    revision = json.loads((ROOT/'chromium/sources.json').read_text())['chromium']['revision']
    originals = {p: subprocess.check_output(['git', '-C', str(args.source_root), 'show', revision+':'+p],
                 env=dict(os.environ, GIT_NO_LAZY_FETCH='1')) for p in HASHES}
    assert all(hashlib.sha256(originals[p]).hexdigest() == HASHES[p] for p in HASHES)
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
    compiler = Path(shutil.which('c++')).resolve(strict=True)
    harness = Path(__file__).with_name('webaudio_clock_test.cc')
    report = dict(source_sha256=HASHES, patch_sha256=hashlib.sha256(PATCH.read_bytes()).hexdigest(),
        harness_sha256=hashlib.sha256(harness.read_bytes()).hexdigest(), runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        compiler_sha256=hashlib.sha256(compiler.read_bytes()).hexdigest(), hardware_accepted=False, results={})
    with tempfile.TemporaryDirectory(prefix='webaudio-clock-') as temporary:
        temp = Path(temporary)
        for path, data in originals.items():
            target = temp/path;target.parent.mkdir(parents=True, exist_ok=True);target.write_bytes(data)
        subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(PATCH)], cwd=temp, check=True)
        subprocess.run(['git', 'apply', '--whitespace=error-all', str(PATCH)], cwd=temp, check=True)
        proxy = originals[PROXY].decode()
        shared = proxy[:proxy.index('#include')]+proxy[proxy.index('class SharedAudioRenderer :'):proxy.index('\n}  // namespace', proxy.index('class SharedAudioRenderer :'))]
        (temp/'shared_renderer.inc').write_text(shared)
        for name, source in [('original', originals[CC].decode()), ('patched', (temp/CC).read_text())]:
            (temp/'sink_methods.inc').write_text(extract(source))
            binary = temp/('test-'+name)
            subprocess.run([str(compiler), '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I'+str(temp), str(harness), '-o', str(binary)], check=True)
            env = dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1')
            mode = 'control' if name == 'original' else 'fixed'
            run = subprocess.run([str(binary), mode], env=env, text=True, capture_output=True, timeout=10, check=True)
            assert not run.stderr, run.stderr
            report['results'][name] = json.loads(run.stdout)
            if name == 'original':
                failed = subprocess.run([str(binary), 'fixed'], env=env, text=True, capture_output=True, timeout=10)
                assert failed.returncode == -signal.SIGABRT and 'delegate->refs == 1 && factory_calls == 1' in failed.stderr
                report['original_fails_new_expectation'] = True
                if args.output:
                    (args.output/'original-regression.txt').write_text(failed.stderr)
    if args.output:
        (args.output/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
