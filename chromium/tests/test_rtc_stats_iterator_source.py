# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run the actual pinned iterator against explicit storage/IDL/GC boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

PROJECT=Path(__file__).resolve().parents[2]
SOURCE=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))
BASE='d3091a1912a6669eb7bf4afac17352c9c314b04d'
FILE='third_party/blink/renderer/modules/peerconnection/rtc_stats_report.cc'
PATCH=PROJECT/'chromium/patches/0520-release-exhausted-rtc-stats-iterator.patch'
ORIGINAL='837d503f5edb59221df58c9ff1ad7e2cd71eb85740276879b8d8aff9c355b8a2'


def sha(data):return hashlib.sha256(data).hexdigest()


def run():
    assert subprocess.check_output(['git','-C',str(SOURCE),'rev-parse','HEAD'],text=True).strip()==BASE
    original=subprocess.check_output(['git','-C',str(SOURCE),'show',BASE+':'+FILE],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
    assert sha(original)==ORIGINAL
    assert subprocess.check_output(['git','apply','--numstat',str(PATCH)],text=True).strip()=='5\t0\t'+FILE
    fixture=Path(__file__).with_name('rtc_stats_iterator_fixture.cc');outcomes={}
    with tempfile.TemporaryDirectory(prefix='pen-rtc-stats-iterator-') as directory:
        root=Path(directory);path=root/FILE;path.parent.mkdir(parents=True);path.write_bytes(original)
        subprocess.run(['git','apply','--check','--whitespace=error-all',str(PATCH)],cwd=root,check=True)
        subprocess.run(['git','apply','--whitespace=error-all',str(PATCH)],cwd=root,check=True)
        candidate=path.read_bytes()
        assert candidate==(SOURCE/FILE).read_bytes(),'Managed source differs from the production patch'
        removed=candidate.decode().replace('    if (!report_) {\n      return false;\n    }\n','',1).replace(
            '      // A completed iterator no longer needs to retain the native report.\n      report_.reset();\n','',1)
        assert removed.encode()==original,'Unrelated stats conversion/behavior change'
        for name,text,expected in [('original',original,6),('candidate',candidate,0)]:
            matches=re.findall(r'class RTCStatsReportIterationSource final\n.*?\n};',text.decode(),re.S)
            assert len(matches)==1
            code=fixture.read_text().replace('/* ACTUAL_ITERATOR */',matches[0])
            cc=root/(name+'.cc');binary=root/name;cc.write_text(code)
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',str(cc),'-o',str(binary)],check=True,timeout=60)
            result=subprocess.run([str(binary)],capture_output=True,text=True,timeout=15,
                env={**os.environ,'ASAN_OPTIONS':'abort_on_error=1:detect_leaks=1','UBSAN_OPTIONS':'halt_on_error=1'})
            assert result.returncode==expected and not result.stderr,(name,result.returncode,result.stdout,result.stderr)
            assert ('EXHAUSTED_HANDLE_RETAINED' if expected else '2048 shared/exhausted/filtered cases') in result.stdout
            outcomes[name]={'exit':result.returncode,'stdout':result.stdout}
    return dict(kind='actual_rtc_stats_iterator_release',revision=BASE,original_sha256=ORIGINAL,
        patch_sha256=sha(PATCH.read_bytes()),fixture_sha256=sha(fixture.read_bytes()),runner_sha256=sha(Path(__file__).read_bytes()),
        outcomes=outcomes,limits=['The actual iterator executes under ASan/UBSan with native storage, IDL and Oilpan boundaries mocked.',
            'Shared live report owners intentionally retain their data; this does not prove whole-engine memory reduction or solve all growth.'])


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path);args=parser.parse_args()
    if not SOURCE.is_dir():
        if args.output:raise ValueError('Pinned local source required')
        print('SKIP actual RTCStats iterator: no pinned local source')
    else:
        result=run()
        if args.output:
            with args.output.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
            args.output.chmod(0o600)
        print(json.dumps(result,indent=2))
