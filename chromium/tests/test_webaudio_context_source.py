# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Replay context ownership patch and execute its actual native control chain."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import tempfile
from test_webaudio_clock import ROOT, CC, HEADER, PROXY, HASHES, extract


def method(source, key):
    pos = source.index(key)
    return source[source.rfind('\n', 0, pos)+1:source.index('\n}\n', pos)+3]


def main():
    source = Path(os.environ.get('CHROMIUM_SOURCE', '/srv/Pb-build/research/chromium/chromium-150'))
    if not source.is_dir():
        print('SKIP actual context source: provide CHROMIUM_SOURCE; no download')
        return
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    revision = json.loads((ROOT/'chromium/sources.json').read_text())['chromium']['revision']
    patches = [ROOT/'chromium/patches'/name for name in ('0370-webrtc-webaudio-decoder-clock.patch','0380-webaudio-context-clock-ownership.patch')]
    paths = {PROXY}
    for patch in patches:
        paths.update(line.split('\t')[-1] for line in subprocess.check_output(['git','apply','--numstat',str(patch)],text=True).splitlines())
    originals = {p:subprocess.check_output(['git','-C',str(source),'show',revision+':'+p],env=dict(os.environ,GIT_NO_LAZY_FETCH='1')) for p in paths}
    assert all(hashlib.sha256(originals[p]).hexdigest() == sha for p, sha in HASHES.items())
    with tempfile.TemporaryDirectory(prefix='webaudio-context-') as directory:
        temp = Path(directory)
        for p, data in originals.items():
            target=temp/p;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
        for patch in patches:
            subprocess.run(['git','apply','--check','--whitespace=error-all',str(patch)],cwd=temp,check=True)
            subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=temp,check=True)
        cc=(temp/CC).read_text();proxy=originals[PROXY].decode()
        (temp/'sink_methods.inc').write_text(extract(cc)+'\n'+method(cc,'WebAudioMediaStreamAudioSink::SetIsActive('))
        (temp/'shared_renderer.inc').write_text(proxy[:proxy.index('#include')]+proxy[proxy.index('class SharedAudioRenderer :'):proxy.index('\n}  // namespace',proxy.index('class SharedAudioRenderer :'))])
        parts=[]
        for path,names in [
            ('third_party/blink/renderer/platform/mediastream/media_stream_web_audio_source.cc',['MediaStreamWebAudioSource::SetIsActive(']),
            ('third_party/blink/renderer/modules/webaudio/media_stream_audio_source_handler.cc',['MediaStreamAudioSourceHandler::SetContextRunning(']),
            ('third_party/blink/renderer/modules/webaudio/base_audio_context.cc',['BaseAudioContext::MediaStreamSourcesAreRunning(','BaseAudioContext::UpdateMediaStreamSourceState('])]:
            code=(temp/path).read_text();parts.append(code[:code.index('#include')]);parts.extend(method(code,name) for name in names)
        (temp/'context_methods.inc').write_text('\n'.join(parts))
        binary=temp/'context-test'
        subprocess.run([shutil.which('c++'),'-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-pie','-no-pie','-DPEN_CONTEXT_CLOCK_TEST','-I'+str(temp),
            str(Path(__file__).with_name('webaudio_clock_test.cc')),'-o',str(binary)],check=True)
        done=subprocess.run([str(binary),'fixed'],text=True,capture_output=True,timeout=10,check=True,
            env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
        assert not done.stderr,done.stderr
        print(done.stdout.strip())


if __name__=='__main__':
    main()
